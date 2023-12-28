<?xml version="1.0" encoding="utf-8"?>
<!-- *********************************************************************** -->
<!-- XSL template for TMOrganizer -->
<!-- Usage: Live and Ministry Meeting printout -->
<!-- Author: Hanöfner Harald -->
<!-- *********************************************************************** -->

<xsl:stylesheet version="1.0"
    xmlns:tmo="http://4hy.de/tmorganizer/printing"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:fo="http://www.w3.org/1999/XSL/Format"
    xmlns:str="http://exslt.org/strings"
    xmlns:dates="http://exslt.org/dates-and-times"
    xmlns:xalan="http://xml.apache.org/xalan"
    xmlns:javastr="xalan:java/java.lang.String">

  <xsl:import href="lmm-styles.xsl"/>
  <xsl:output method="xml" indent="yes"/>

  <!-- get language from given parameter and load messages file -->
  <!-- Using example: "$messages/Name/tmsg[@lang=$lang]" -->
  <xsl:param name="lang" />
  <xsl:variable name="messages" select="document('messages.xml')/messages"/>
  
  <!-- get positioning for fill out the form sheet from xml-file -->
  <xsl:variable name="positioning" select="document('positioning-s89.xml')/positioning/sheet[@lang=$lang]"/>

  <xsl:template match="/">
    <fo:root>

      <!-- defines the layout master -->
      <fo:layout-master-set>
        <fo:simple-page-master master-name="MasterPage"
              page-height="11.3cm" page-width="8.5cm" margin="0.5cm">
          <fo:region-body extent="0.0cm"/>
        </fo:simple-page-master>
      </fo:layout-master-set>

      <!-- starts actual layout -->
      <fo:page-sequence master-reference="MasterPage">

        <!-- page body -->
        <fo:flow flow-name="xsl-region-body">

          <!-- check nodes and raise an error message if there are none -->
          <xsl:variable name="nodes" select="/tmo:tmodata/tmo:meetings//tmo:node[@selected='1' and tmo:n_mtyp='1' and tmo:n_name!='']"/>
          <xsl:if test="count($nodes)=0">
            <fo:block xsl:use-attribute-sets="h1" color="red" text-align="center">
              <xsl:value-of select="$messages/NoValidData/tmsg[@lang=$lang]"/>
            </fo:block>
          </xsl:if>

          <!-- iterate through all nodes -->
          <xsl:for-each select="$nodes">

            <!-- get the current student dependent to node -->
            <xsl:variable name="fullname" select="tmo:n_name"/>
            <xsl:variable name="student" select="//tmo:students/tmo:student[tmo:s_name=$fullname]"/>

            <!-- name -->
            <fo:block-container xsl:use-attribute-sets="body" absolute-position="fixed" overflow="hidden">
              <xsl:attribute name="top"><xsl:value-of select="$positioning/NameField/pos/@top"/></xsl:attribute>
              <xsl:attribute name="left"><xsl:value-of select="$positioning/NameField/pos/@left"/></xsl:attribute>
              <fo:block font-weight="bold">
                <xsl:if test="$student/tmo:s_male='1'">
                  <xsl:attribute name="color">blue</xsl:attribute>
                </xsl:if>
                <xsl:if test="$student/tmo:s_female='1'">
                  <xsl:attribute name="color">DeepPink</xsl:attribute>
                </xsl:if>
                <xsl:value-of select="tmo:n_name"/>
              </fo:block>
            </fo:block-container>

            <!-- assistant -->
            <fo:block-container xsl:use-attribute-sets="body" absolute-position="fixed" overflow="hidden">
              <xsl:attribute name="top"><xsl:value-of select="$positioning/AssistantField/pos/@top"/></xsl:attribute>
              <xsl:attribute name="left"><xsl:value-of select="$positioning/AssistantField/pos/@left"/></xsl:attribute>
              <fo:block>
                <xsl:value-of select="tmo:n_assistants_full"/>
              </fo:block>
            </fo:block-container>

            <!-- date -->
            <fo:block-container xsl:use-attribute-sets="body" absolute-position="fixed" overflow="hidden">
              <xsl:attribute name="top"><xsl:value-of select="$positioning/DateField/pos/@top"/></xsl:attribute>
              <xsl:attribute name="left"><xsl:value-of select="$positioning/DateField/pos/@left"/></xsl:attribute>
              <fo:block>
                <xsl:call-template name="DateStr"/>
              </fo:block>
            </fo:block-container>

            <!-- assignment type block -->
            <fo:block-container xsl:use-attribute-sets="body" absolute-position="fixed" font-size="10" font-weight="bold" overflow="hidden">
              <xsl:choose>
                <xsl:when test="tmo:n_typ='9'">
                  <xsl:attribute name="top"><xsl:value-of select="$positioning/TypeBibelReading/pos/@top"/></xsl:attribute>
                  <xsl:attribute name="left"><xsl:value-of select="$positioning/TypeBibelReading/pos/@left"/></xsl:attribute>
                  <fo:block>X</fo:block>
                </xsl:when>
                <xsl:when test="tmo:n_typ='10'">
                  <xsl:attribute name="top"><xsl:value-of select="$positioning/TypeInitialCall/pos/@top"/></xsl:attribute>
                  <xsl:attribute name="left"><xsl:value-of select="$positioning/TypeInitialCall/pos/@left"/></xsl:attribute>
                  <fo:block>X</fo:block>
                </xsl:when>
                <xsl:when test="tmo:n_typ='11'">
                  <xsl:choose>
                    <xsl:when test="contains(tmo:n_title, $positioning/TypeReturnVisit/pos[1]/@numeral)">                      
                      <xsl:attribute name="top"><xsl:value-of select="$positioning/TypeReturnVisit/pos[1]/@top"/></xsl:attribute>
                      <xsl:attribute name="left"><xsl:value-of select="$positioning/TypeReturnVisit/pos[1]/@left"/></xsl:attribute>
                      <fo:block>X</fo:block>
                    </xsl:when>  
                    <xsl:when test="contains(tmo:n_title, $positioning/TypeReturnVisit/pos[2]/@numeral)">                      
                      <xsl:attribute name="top"><xsl:value-of select="$positioning/TypeReturnVisit/pos[2]/@top"/></xsl:attribute>
                      <xsl:attribute name="left"><xsl:value-of select="$positioning/TypeReturnVisit/pos[2]/@left"/></xsl:attribute>
                      <fo:block>X</fo:block>
                    </xsl:when>                  
                    <xsl:otherwise>
                      <xsl:attribute name="top"><xsl:value-of select="$positioning/TypeOther/pos/@top"/></xsl:attribute>
                      <xsl:attribute name="left"><xsl:value-of select="$positioning/TypeOther/pos/@left"/></xsl:attribute>
                      <fo:block>X</fo:block>
                      <fo:block-container xsl:use-attribute-sets="body" absolute-position="fixed" overflow="hidden" wrap-option="no-wrap">
                        <xsl:attribute name="top"><xsl:value-of select="$positioning/OtherField/pos/@top"/></xsl:attribute>
                        <xsl:attribute name="left"><xsl:value-of select="$positioning/OtherField/pos/@left"/></xsl:attribute>
                        <xsl:attribute name="width"><xsl:value-of select="$positioning/OtherField/pos/@width"/></xsl:attribute>
                        <fo:block font-weight="normal" font-size="8">
                          <xsl:value-of select="tmo:n_title"/>
                        </fo:block>
                      </fo:block-container>
                    </xsl:otherwise>
                  </xsl:choose>
                </xsl:when>
                <xsl:when test="tmo:n_typ='12'">
                  <xsl:attribute name="top"><xsl:value-of select="$positioning/TypeBibelStudy/pos/@top"/></xsl:attribute>
                  <xsl:attribute name="left"><xsl:value-of select="$positioning/TypeBibelStudy/pos/@left"/></xsl:attribute>
                  <fo:block>X</fo:block>
                </xsl:when>
                <xsl:when test="tmo:n_typ='6'">
                  <xsl:attribute name="top"><xsl:value-of select="$positioning/TypeTalk/pos/@top"/></xsl:attribute>
                  <xsl:attribute name="left"><xsl:value-of select="$positioning/TypeTalk/pos/@left"/></xsl:attribute>
                  <fo:block>X</fo:block>
                </xsl:when>
                <xsl:otherwise>
                  <xsl:attribute name="top"><xsl:value-of select="$positioning/TypeOther/pos/@top"/></xsl:attribute>
                  <xsl:attribute name="left"><xsl:value-of select="$positioning/TypeOther/pos/@left"/></xsl:attribute>
                  <fo:block>X</fo:block>                  
                  <fo:block-container xsl:use-attribute-sets="body" absolute-position="fixed" overflow="hidden" wrap-option="no-wrap">
                    <xsl:attribute name="top"><xsl:value-of select="$positioning/OtherField/pos/@top"/></xsl:attribute>
                    <xsl:attribute name="left"><xsl:value-of select="$positioning/OtherField/pos/@left"/></xsl:attribute>
                    <xsl:attribute name="width"><xsl:value-of select="$positioning/OtherField/pos/@width"/></xsl:attribute>
                    <fo:block font-weight="normal" font-size="8">
                      <xsl:value-of select="tmo:n_title"/>
                    </fo:block>
                  </fo:block-container>                  
                </xsl:otherwise>
              </xsl:choose>
            </fo:block-container>

            <!-- room block -->
            <fo:block-container xsl:use-attribute-sets="body" absolute-position="fixed" font-size="10" font-weight="bold" overflow="hidden">
              <xsl:choose>
                <xsl:when test="tmo:n_room='2'">
                  <xsl:attribute name="top"><xsl:value-of select="$positioning/AuxiliaryClassroom1/pos/@top"/></xsl:attribute>
                  <xsl:attribute name="left"><xsl:value-of select="$positioning/AuxiliaryClassroom1/pos/@left"/></xsl:attribute>
                  <fo:block>X</fo:block>
                </xsl:when>
                <xsl:when test="tmo:n_room='3'">
                  <xsl:attribute name="top"><xsl:value-of select="$positioning/AuxiliaryClassroom2/pos/@top"/></xsl:attribute>
                  <xsl:attribute name="left"><xsl:value-of select="$positioning/AuxiliaryClassroom2/pos/@left"/></xsl:attribute>
                  <fo:block>X</fo:block>
                </xsl:when>
                <xsl:otherwise>
                  <xsl:attribute name="top"><xsl:value-of select="$positioning/MainHall/pos/@top"/></xsl:attribute>
                  <xsl:attribute name="left"><xsl:value-of select="$positioning/MainHall/pos/@left"/></xsl:attribute>
                  <fo:block>X</fo:block>
                </xsl:otherwise>
              </xsl:choose>
            </fo:block-container>

            <fo:block page-break-after="always">
            </fo:block>
          </xsl:for-each>
        </fo:flow>
      </fo:page-sequence>
    </fo:root>
  </xsl:template>

  <!-- ************************** -->
  <!-- form local datetime string -->
  <xsl:template name="DateStr">

    <!-- build variables -->
    <xsl:variable name="daynames" select="str:split($messages/Weekdays_short/tmsg[@lang=$lang], ',')"/>
    <xsl:variable name="monthnames" select="str:split($messages/MonthsNames/tmsg[@lang=$lang], ',')"/>
    <xsl:variable name="wdaynum" select="number(tmo:n_mweekdaynum)+1"/>
    <xsl:variable name="dttuple" select="str:tokenize(tmo:n_mdt_iso, '-T:')"/>

    <xsl:variable name="wday" select="$daynames[$wdaynum]"/>
    <xsl:variable name="day" select="number($dttuple[3])"/>
    <xsl:variable name="month" select="$monthnames[number($dttuple[2])]"/>
    <xsl:variable name="year" select="number($dttuple[1])"/>

    <!-- form date string -->
    <xsl:variable name="outdt" select="$messages/DateFormat/tmsg[@lang=$lang]"/>
    <xsl:variable name="outdt" select="javastr:replaceAll(string($outdt), '\$B', string($wday))"/>
    <xsl:variable name="outdt" select="javastr:replaceAll(string($outdt), '\$D', string($day))"/>
    <xsl:variable name="outdt" select="javastr:replaceAll(string($outdt), '\$M', string($month))"/>
    <xsl:variable name="outdt" select="javastr:replaceAll(string($outdt), '\$Y', string($year))"/>
    <xsl:value-of select="$outdt"/>

  </xsl:template>

</xsl:stylesheet>
